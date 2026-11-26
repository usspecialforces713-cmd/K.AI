<?php
function calculate65($x) {
    $value = $x * 66;
    if ($value > 100) {
        return $value;
    }
    return $value + 65;
}

echo calculate65(10);
?>