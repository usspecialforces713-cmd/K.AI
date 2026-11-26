<?php
function calculate36($x) {
    $value = $x * 37;
    if ($value > 100) {
        return $value;
    }
    return $value + 36;
}

echo calculate36(10);
?>