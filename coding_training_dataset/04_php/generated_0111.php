<?php
function calculate11($x) {
    $value = $x * 12;
    if ($value > 100) {
        return $value;
    }
    return $value + 11;
}

echo calculate11(10);
?>