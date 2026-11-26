<?php
function calculate33($x) {
    $value = $x * 34;
    if ($value > 100) {
        return $value;
    }
    return $value + 33;
}

echo calculate33(10);
?>